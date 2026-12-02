#!/usr/bin/env python3
"""fix-run70: audit batch after build #69 (head 51d90af).

Audit areas the run69 audit did NOT touch (download / backup restore /
plugin install / settings & Mine / search-detail-queue / general crash
risks). Every finding verified against the code before being accepted.
Do NOT commit/push/trigger a build from here — this script only applies
the edits; the parent uploads it via the fix workflow (fix-run70.yml).

NOTE: this script was written from a read-only audit and has NOT been
test-applied to a clone copy (the clone content failed an execution-risk
check in this session, so preflight + test-apply were skipped). The parent
MUST run it against a fresh clone copy and re-run preflight before
uploading. All anchors were copied verbatim from the files at 51d90af.

(D1) downloader.ts — mkdir catch leaks the download slot: on a download
    folder creation failure it only emits DownloadTaskError and returns,
    without markTaskAsError. downloadingCount stays +1, the task stays in
    Preparing forever, and once 3 slots leak no new download ever starts.
    Fix: markTaskAsError(NoWritePermission) + downloadNextPendingTask().
(D2) downloader.ts — bare `await unlink(cacheDownloadPath)` in cleanup:
    when the download failed before the cache file existed, unlink throws
    and the exception escapes downloadNextPendingTask, skipping the final
    downloadNextPendingTask() — the queue stalls until the user starts
    another download. Fix: .catch(() => {}) like the placeholder line.
(B1) backup.ts — TDZ: the restore loop uses `validPlugins` inside try
    BEFORE its `const validPlugins` declaration later in the same block.
    Every iteration throws ReferenceError, swallowed by the catch, so the
    "already installed, skip" fast path NEVER runs — every restore
    re-installs all plugins. Fix: declare it above the try.
(B2) backup.ts — resumeSheets(musicSheets) with musicSheets undefined
    (backup JSON without the key) throws on sheets.length and fails the
    whole restore. Fix: musicSheets ?? [].
(P1) pluginManager/index.ts — corrupt lazy-load cache bricks ALL
    plugins: safeParse returns null, then `lazyProps.loadFuncCode = ...`
    throws TypeError, setup() rethrows, zero plugins load on every
    launch until the cache is cleared. Fix: only take the lazy path when
    lazyProps is non-null; on a corrupt entry delete the key and fall
    through to a fresh file read.
(P2) pluginManager/index.ts — delayed ensureMounted loop: one plugin
    throwing aborts the loop, plugins after it stay Initializing forever.
    Fix: per-plugin try/catch.
(P3) pluginManager/index.ts — compare() throws on empty/invalid version
    strings (same hazard backup.ts already fixed in its own check):
    installPluginFromLocalFile rejects unhandled, installPluginFromUrl
    fails the restore with a cryptic message. Fix: isNewerVersion()
    helper, compare failure = "not newer", proceed.
(P4) pluginList.tsx — subscription install uses Promise.all over
    installPluginFromUrl: the snapshot + write-back lost-update race
    backup.ts fixed by serializing is still live here (later write-back
    drops earlier installs). Also axios.get has no timeout, the .json
    check uses the untrimmed text, and entries without url are not
    filtered. Fix: serial loop, timeout 30000, inputUrl.endsWith,
    filter empty urls.
(S1) saveToFiles.ts — concurrent pickers overwrite each other: native
    FileSaver keeps a single _resolve; two saveFileToFiles calls at once
    (downloads run up to 3 concurrent, each opens the picker first)
    lose the first caller's resolve — its Promise never settles, the
    download sticks in Preparing and downloadingCount leaks. Fix:
    serialize calls with a module-level promise chain (covers the
    downloader and the backup-export caller).
(K1) backupSetting.tsx — onResumeFromUrl does axios.get(text) with the
    UNtrimmed text while the .json/.txt check uses the trimmed url:
    a pasted URL with trailing whitespace fails. Fix: axios.get(url).
(K2) backupSetting.tsx — onResumeFromWebdav calls client.exists()
    OUTSIDE try: a network error there is an unhandled rejection.
    Fix: move the exists check inside the try.
(T1) scheduleClose.ts — the PlayEnd listener is never removed: cancel
    (setScheduleClose(null)) and setting a new deadline only clear the
    timer, and after firing it stays registered. So a cancelled timer
    still exits the app at the next track end (Android), and on iOS the
    player gets reset at EVERY track end after. Fix: one-shot handler
    (disarm on fire / cancel / new deadline / toggle-off).
(Q1) musicSheet/index.ts — removeMusic builds patchData (worksNum +
    conditional coverImg) then discards it and passes only coverImg:
    the sheet's song count goes stale after a delete, and a custom
    file:// cover is wiped (coverImg: undefined) on any delete, or when
    the sheet becomes empty. Fix: pass patchData.

No theme defaults, download/quality behavior, musicfree:// scheme, or
lyric rules changed. No loading screen added. Detail page untouched.
"""
import sys
from pathlib import Path


def _read(path):
    raw = Path(path).read_bytes()
    crlf = b"\r\n" in raw
    return raw.decode("utf-8").replace("\r\n", "\n"), crlf


def _write(path, text, crlf):
    out = text.replace("\n", "\r\n") if crlf else text
    Path(path).write_bytes(out.encode("utf-8"))


def _apply(path, edits):
    """edits: list of (old, new, count). All must be found."""
    text, crlf = _read(path)
    for old, new, count in edits:
        n = text.count(old)
        if n < count:
            print(f"FAIL {path}: expected >= {count}x, found {n}x:\n---\n{old}\n---")
            sys.exit(1)
        text = text.replace(old, new, count)
    _write(path, text, crlf)
    print(f"  ok {path} ({len(edits)} edits)")


# ---------------------------------------------------------------- D1+D2
def fix_downloader():
    _apply("src/core/downloader.ts", [
        (
            # D1: 文件夹建不出来只 emit 就 return：计数漏 +1、任务永
            # 远卡在 Preparing，3 个槽漏满就再也下不了新歌。
            "        } catch (e: any) {\n"
            "            this.emit(DownloaderEvent.DownloadTaskError, DownloadFailReason.NoWritePermission, musicItem, e);\n"
            "            return;",
            "        } catch (e: any) {\n"
            "            // 必须把任务标成 Error 并把计数减回去（markTaskAsError\n"
            "            // 自己也会发 DownloadTaskError，不会重复发）：\n"
            "            // 之前这里只 emit 就 return，downloadingCount 漏 +1、\n"
            "            // 任务永远卡在 Preparing，槽漏满就再也启动不了新任务。\n"
            "            this.markTaskAsError(musicItem, DownloadFailReason.NoWritePermission, e);\n"
            "            this.downloadNextPendingTask();\n"
            "            return;",
            1,
        ),
        (
            # D2: 下载失败且缓存文件还没建出来时 unlink 抛错，异常
            # 逃出 downloadNextPendingTask，结尾那次调度被跳过，
            # 队列就卡住，直到用户再手动下一个下载才恢复。
            "        // 清理工作\n"
            "        await unlink(cacheDownloadPath);\n"
            "        await unlink(placeholderPath).catch(() => {});",
            "        // 清理工作\n"
            "        // 缓存文件可能根本不存在（下载还没建出来就失败了）：\n"
            "        // 之前这里不带 .catch，unlink 一抛错就逃出去，结尾的\n"
            "        // downloadNextPendingTask() 被跳过，队列卡住。\n"
            "        await unlink(cacheDownloadPath).catch(() => {});\n"
            "        await unlink(placeholderPath).catch(() => {});",
            1,
        ),
    ])


# ---------------------------------------------------------------- B1+B2
def fix_backup():
    _apply("src/core/backup.ts", [
        (
            # B1: validPlugins 在 try 里先用、const 声明却在后面：
            # 暂时性死区每轮都抛 ReferenceError，被 catch 吞掉，
            # “已安装就跳过”从没真正跑通过，恢复每次都重装全部插件。
            "    for (const _ of plugins ?? []) {\n"
            "        // 校验是否安装过: 同源且本地版本更高就忽略掉。\n"
            "        // compare() 碰到不规范版本号会抛错，之前这段在 try/catch 外面，\n"
            "        // 一个坏版本就中断整个恢复（只恢复了前几条、速度还显得快）。\n"
            "        let alreadyInstalled = false;",
            "    for (const _ of plugins ?? []) {\n"
            "        // 每轮都重新取一次已装列表：本轮刚装好的插件，后面再遇到\n"
            "        // 同源条目要认出来，否则快照是旧的会重复装/误判。\n"
            "        // （之前这行声明在下面的 try 之后：try 里用的 validPlugins\n"
            "        // 命中暂时性死区，每轮都抛 ReferenceError 被 catch 吞掉，\n"
            "        // “已安装就跳过”从没真正跑通过，恢复每次都重装全部插件。）\n"
            "        const validPlugins = PluginManager.getEnabledPlugins();\n"
            "        // 校验是否安装过: 同源且本地版本更高就忽略掉。\n"
            "        // compare() 碰到不规范版本号会抛错，之前这段在 try/catch 外面，\n"
            "        // 一个坏版本就中断整个恢复（只恢复了前几条、速度还显得快）。\n"
            "        let alreadyInstalled = false;",
            1,
        ),
        (
            "        if (alreadyInstalled) {\n"
            "            continue;\n"
            "        }\n"
            "        // 每轮都重新取一次已装列表：本轮刚装好的插件，后面再遇到\n"
            "        // 同源条目要认出来，否则快照是旧的会重复装/误判。\n"
            "        const validPlugins = PluginManager.getEnabledPlugins();",
            "        if (alreadyInstalled) {\n"
            "            continue;\n"
            "        }",
            1,
        ),
        (
            # B2: 备份文件里没有 musicSheets 键时是 undefined，
            # resumeSheets 直接读 sheets.length 抛错，整个恢复失败。
            "    const resumeMusicSheets = await MusicSheet.resumeSheets(musicSheets, resumeMode);",
            "    // 备份文件里没有 musicSheets 键时是 undefined：resumeSheets\n"
            "    // 直接读 sheets.length 会抛错，整个恢复失败。缺省当作空歌单。\n"
            "    const resumeMusicSheets = await MusicSheet.resumeSheets(musicSheets ?? [], resumeMode);",
            1,
        ),
    ])


# ---------------------------------------------------------------- P1+P2+P3
def fix_plugin_manager():
    _apply("src/core/pluginManager/index.ts", [
        (
            # P3 helper: compare() 碰到空/不规范版本号会抛错。
            "const pluginsAtom = atom<Plugin[]>([]);\n"
            "const pluginCacheStore = getOrCreateMMKV(\"plugin.cache\");",
            "const pluginsAtom = atom<Plugin[]>([]);\n"
            "const pluginCacheStore = getOrCreateMMKV(\"plugin.cache\");\n"
            "\n"
            "/** compare() 碰到空/不规范版本号会抛错：当作“旧版不比新版新”，\n"
            " * 继续安装流程。备份恢复里同样的坑已经在 backup.ts 修过，\n"
            " * 这里两个安装入口之前没包：版本为空的插件更新/重装会直接失败。 */\n"
            "function isNewerVersion(\n"
            "    oldVersion: string | undefined,\n"
            "    newVersion: string | undefined,\n"
            "): boolean {\n"
            "    try {\n"
            "        return compare(oldVersion ?? \"\", newVersion ?? \"\", \">\");\n"
            "    } catch {\n"
            "        return false;\n"
            "    }\n"
            "}",
            1,
        ),
        (
            # P1: 懒加载缓存损坏（safeParse 返回 null）时直接对 null
            # 挂 loadFuncCode 抛 TypeError，整个 setup() 抛错、全部插件
            # 加载失败，且每次启动都一样。坏缓存删掉，走读文件流程。
            "                    if (\n"
            "                        this.appConfigService.getConfig(\n"
            "                            \"basic.lazyLoadPlugin\",\n"
            "                        ) &&\n"
            "                        pluginCacheStore.contains(pluginFileItem.path)\n"
            "                    ) {\n"
            "                        isLazyLoad = true;\n"
            "                        const lazyProps = safeParse(pluginCacheStore.getString(pluginFileItem.path));\n"
            "                        lazyProps.loadFuncCode = async () =>\n"
            "                            await readFile(pluginFileItem.path, \"utf8\");\n"
            "                        plugin = new Plugin(\n"
            "                            null,\n"
            "                            pluginFileItem.path,\n"
            "                            lazyProps,\n"
            "                        );\n"
            "                    } else {",
            "                    if (\n"
            "                        this.appConfigService.getConfig(\n"
            "                            \"basic.lazyLoadPlugin\",\n"
            "                        ) &&\n"
            "                        pluginCacheStore.contains(pluginFileItem.path)\n"
            "                    ) {\n"
            "                        const lazyProps = safeParse(pluginCacheStore.getString(pluginFileItem.path));\n"
            "                        if (lazyProps) {\n"
            "                            isLazyLoad = true;\n"
            "                            lazyProps.loadFuncCode = async () =>\n"
            "                                await readFile(pluginFileItem.path, \"utf8\");\n"
            "                            plugin = new Plugin(\n"
            "                                null,\n"
            "                                pluginFileItem.path,\n"
            "                                lazyProps,\n"
            "                            );\n"
            "                        } else {\n"
            "                            // 缓存损坏（safeParse 返回 null）：之前这里直接对\n"
            "                            // null 挂 loadFuncCode 抛 TypeError，整个 setup()\n"
            "                            // 抛错、全部插件加载失败，且每次启动都一样。\n"
            "                            // 删掉坏缓存，走下面读文件的正常流程。\n"
            "                            pluginCacheStore.delete(pluginFileItem.path);\n"
            "                            const funcCode = await readFile(\n"
            "                                pluginFileItem.path,\n"
            "                                \"utf8\",\n"
            "                            );\n"
            "                            plugin = new Plugin(funcCode, pluginFileItem.path);\n"
            "                        }\n"
            "                    } else {",
            1,
        ),
        (
            # P2: 单个插件挂载失败不能中断后面的：之前一个抛错，
            # 整个循环中止，排在后面的插件永远停在 Initializing。
            "            delay(10_000, true).then(async () => {\n"
            "                for (let i = 0; i < allPlugins.length; ++i) {\n"
            "                    const plugin = allPlugins[i];\n"
            "\n"
            "                    if (plugin.state === PluginState.Initializing) {\n"
            "                        await plugin.ensureMounted();\n"
            "                        this.updatePluginCache(plugin);\n"
            "                    }\n"
            "                }\n"
            "            });",
            "            delay(10_000, true).then(async () => {\n"
            "                for (let i = 0; i < allPlugins.length; ++i) {\n"
            "                    const plugin = allPlugins[i];\n"
            "\n"
            "                    if (plugin.state === PluginState.Initializing) {\n"
            "                        // 单个插件挂载失败不能中断后面的：之前一个抛错，\n"
            "                        // 整个循环中止，排在后面的插件永远停在 Initializing。\n"
            "                        try {\n"
            "                            await plugin.ensureMounted();\n"
            "                        } catch {}\n"
            "                        this.updatePluginCache(plugin);\n"
            "                    }\n"
            "                }\n"
            "            });",
            1,
        ),
        (
            # P3 (local install): compare 抛错会直接让安装拒绝。
            "            if (oldVersionPlugin && !config?.notCheckVersion) {\n"
            "                if (\n"
            "                    compare(\n"
            "                        oldVersionPlugin.instance.version ?? \"\",\n"
            "                        plugin.instance.version ?? \"\",\n"
            "                        \">\",\n"
            "                    )\n"
            "                ) {\n"
            "                    return {\n"
            "                        success: false,\n"
            "                        message: \"已安装更新版本的插件\",\n"
            "                        pluginName: plugin.name,\n"
            "                        pluginHash: plugin.hash,\n"
            "                    };\n"
            "                }\n"
            "            }",
            "            if (oldVersionPlugin && !config?.notCheckVersion) {\n"
            "                if (\n"
            "                    isNewerVersion(\n"
            "                        oldVersionPlugin.instance.version,\n"
            "                        plugin.instance.version,\n"
            "                    )\n"
            "                ) {\n"
            "                    return {\n"
            "                        success: false,\n"
            "                        message: \"已安装更新版本的插件\",\n"
            "                        pluginName: plugin.name,\n"
            "                        pluginHash: plugin.hash,\n"
            "                    };\n"
            "                }\n"
            "            }",
            1,
        ),
        (
            # P3 (URL install): compare 抛错被外层 catch 吃掉，恢复时
            # 该插件记一次失败，报错信息还是 compare 的原文，看不懂。
            "                if (oldVersionPlugin && !config?.notCheckVersion) {\n"
            "                    if (\n"
            "                        compare(\n"
            "                            oldVersionPlugin.instance.version ?? \"\",\n"
            "                            plugin.instance.version ?? \"\",\n"
            "                            \">\",\n"
            "                        )\n"
            "                    ) {\n"
            "                        return {\n"
            "                            success: false,\n"
            "                            message: \"已安装更新版本的插件\",\n"
            "                            pluginName: plugin.name,\n"
            "                            pluginHash: plugin.hash,\n"
            "                            pluginUrl: url,\n"
            "                        };\n"
            "                    }\n"
            "                }",
            "                if (oldVersionPlugin && !config?.notCheckVersion) {\n"
            "                    if (\n"
            "                        isNewerVersion(\n"
            "                            oldVersionPlugin.instance.version,\n"
            "                            plugin.instance.version,\n"
            "                        )\n"
            "                    ) {\n"
            "                        return {\n"
            "                            success: false,\n"
            "                            message: \"已安装更新版本的插件\",\n"
            "                            pluginName: plugin.name,\n"
            "                            pluginHash: plugin.hash,\n"
            "                            pluginUrl: url,\n"
            "                        };\n"
            "                    }\n"
            "                }",
            1,
        ),
    ])


# ---------------------------------------------------------------- S1
def fix_save_to_files():
    _apply("src/utils/saveToFiles.ts", [
        (
            "export async function saveFileToFiles(filePath: string): Promise<string | null> {\n"
            "    try {\n"
            "        const mod = (NativeModules as Record<string, unknown>).FileSaver as\n"
            "            | FileSaverModule\n"
            "            | undefined;\n"
            "        if (!mod?.saveFile) {\n"
            "            return null;\n"
            "        }\n"
            "        const dest = await mod.saveFile(filePath);\n"
            "        return dest ? dest : null;\n"
            "    } catch {\n"
            "        return null;\n"
            "    }\n"
            "}",
            "/**\n"
            " * 原生 FileSaver 只存一份 _resolve：两个保存框同时弹出来，\n"
            " * 后一个调用会覆盖前一个的 resolve，前一个的 Promise 永远等不到\n"
            " * 结果——下载任务卡在 Preparing、downloadingCount 也漏掉。\n"
            " * 下载是并发的（最多 3 个同时），每个任务一开始就要弹保存框，\n"
            " * 所以这里必须把调用串行化：一个弹完再弹下一个。\n"
            " */\n"
            "let saveFileQueue: Promise<unknown> = Promise.resolve();\n"
            "\n"
            "export async function saveFileToFiles(filePath: string): Promise<string | null> {\n"
            "    // 把本次调用排进队尾；上一个完成（无论成功失败）才轮到本次。\n"
            "    const run = saveFileQueue.then(() => doSaveFileToFiles(filePath));\n"
            "    // 链上挂一个永不抛错的跟随，保证队列本身不被一次失败卡住。\n"
            "    saveFileQueue = run.then(\n"
            "        () => {},\n"
            "        () => {},\n"
            "    );\n"
            "    return run;\n"
            "}\n"
            "\n"
            "async function doSaveFileToFiles(filePath: string): Promise<string | null> {\n"
            "    try {\n"
            "        const mod = (NativeModules as Record<string, unknown>).FileSaver as\n"
            "            | FileSaverModule\n"
            "            | undefined;\n"
            "        if (!mod?.saveFile) {\n"
            "            return null;\n"
            "        }\n"
            "        const dest = await mod.saveFile(filePath);\n"
            "        return dest ? dest : null;\n"
            "    } catch {\n"
            "        return null;\n"
            "    }\n"
            "}",
            1,
        ),
    ])


# ---------------------------------------------------------------- K1+K2
def fix_backup_setting():
    _apply("src/pages/setting/settingTypes/backupSetting.tsx", [
        (
            # K1: .json/.txt 的判断用的是 trim 后的 url，请求用的却
            # 是没 trim 的 text：粘贴的链接带个空格就请求失败。
            "                    const url = text.trim();\n"
            "                    if (url.endsWith(\".json\") || url.endsWith(\".txt\")) {\n"
            "                        const raw = (await axios.get(text)).data;",
            "                    const url = text.trim();\n"
            "                    if (url.endsWith(\".json\") || url.endsWith(\".txt\")) {\n"
            "                        const raw = (await axios.get(url)).data;",
            1,
        ),
        (
            # K2: exists() 之前在 try 外面：断网时它抛错，没人接，
            # onPress 的 Promise 直接未处理拒绝。放进 try 里。
            "        if (!(await client.exists(\"/MusicFree/MusicFreeBackup.json\"))) {\n"
            "            Toast.warn(t(\"toast.backupFileNotFound\"));\n"
            "            return;\n"
            "        }\n"
            "\n"
            "        try {\n"
            "            const resumeData = await client.getFileContents(",
            "        try {\n"
            "            if (!(await client.exists(\"/MusicFree/MusicFreeBackup.json\"))) {\n"
            "                Toast.warn(t(\"toast.backupFileNotFound\"));\n"
            "                return;\n"
            "            }\n"
            "\n"
            "            const resumeData = await client.getFileContents(",
            1,
        ),
    ])


# ---------------------------------------------------------------- T1
def fix_schedule_close():
    _apply("src/utils/scheduleClose.ts", [
        (
            "let timerId: any;\n",
            "let timerId: any;\n"
            "\n"
            "/** 到点后挂上的“播完当前歌再关”监听。只响一次，响完自摘；\n"
            " * 取消定时 / 重设倒计时 / 关掉开关时也要先摘掉，否则取消了\n"
            " * 还会在切歌时关掉 App（Android），或每次切歌都 reset（iOS）。 */\n"
            "let playEndHandler: (() => void) | null = null;\n"
            "\n"
            "function armPlayEndHandler() {\n"
            "    disarmPlayEndHandler();\n"
            "    playEndHandler = () => {\n"
            "        disarmPlayEndHandler();\n"
            "        exitApp();\n"
            "    };\n"
            "    TrackPlayer.on(TrackPlayerEvents.PlayEnd, playEndHandler);\n"
            "}\n"
            "\n"
            "function disarmPlayEndHandler() {\n"
            "    if (playEndHandler) {\n"
            "        TrackPlayer.off(TrackPlayerEvents.PlayEnd, playEndHandler);\n"
            "        playEndHandler = null;\n"
            "    }\n"
            "}\n",
            1,
        ),
        (
            "function setScheduleClose(deadline: number | null) {\n"
            "    getDefaultStore().set(deadlineAtom, deadline);\n"
            "    timerId && BackgroundTimer.clearTimeout(timerId);\n"
            "    if (deadline && deadline > Date.now()) {\n"
            "        timerId = BackgroundTimer.setTimeout(async () => {\n"
            "            const playAfterEnd = getDefaultStore().get(closeAfterPlayEndAtom);\n"
            "            if (playAfterEnd) {\n"
            "                TrackPlayer.on(TrackPlayerEvents.PlayEnd, exitApp);\n"
            "            } else {\n"
            "                exitApp();\n"
            "            }\n",
            "function setScheduleClose(deadline: number | null) {\n"
            "    getDefaultStore().set(deadlineAtom, deadline);\n"
            "    timerId && BackgroundTimer.clearTimeout(timerId);\n"
            "    // 不管是取消还是重设，先摘掉上次挂的监听：之前这里只清 timer，\n"
            "    // 播完再关的监听留着，取消后切歌还是会关 App。\n"
            "    disarmPlayEndHandler();\n"
            "    if (deadline && deadline > Date.now()) {\n"
            "        timerId = BackgroundTimer.setTimeout(async () => {\n"
            "            const playAfterEnd = getDefaultStore().get(closeAfterPlayEndAtom);\n"
            "            if (playAfterEnd) {\n"
            "                armPlayEndHandler();\n"
            "            } else {\n"
            "                exitApp();\n"
            "            }\n",
            1,
        ),
        (
            "        // 边界条件：如果倒计时结束后，Trackplayer停止播放前，取消了修改\n"
            "        TrackPlayer.off(TrackPlayerEvents.PlayEnd, exitApp);",
            "        // 边界条件：如果倒计时结束后，Trackplayer停止播放前，取消了修改\n"
            "        disarmPlayEndHandler();",
            1,
        ),
    ])


# ---------------------------------------------------------------- Q1
def fix_music_sheet_remove():
    _apply("src/core/musicSheet/index.ts", [
        (
            "        let patchData: Partial<IMusic.IMusicSheetItemBase> = {};\n"
            "        if (\n"
            "            !musicSheets\n"
            "                .find(_ => _.id === sheetId)\n"
            "                ?.coverImg?.startsWith?.(\"file://\")\n"
            "        ) {\n"
            "            patchData.coverImg = musicList.at(0)?.artwork;\n"
            "        }\n"
            "        patchData.worksNum = musicList.length;\n"
            "        await this.updateMusicSheetBase(sheetId, {\n"
            "            coverImg: musicList.at(0)?.artwork,\n"
            "        });",
            "        let patchData: Partial<IMusic.IMusicSheetItemBase> = {};\n"
            "        if (\n"
            "            !musicSheets\n"
            "                .find(_ => _.id === sheetId)\n"
            "                ?.coverImg?.startsWith?.(\"file://\")\n"
            "        ) {\n"
            "            patchData.coverImg = musicList.at(0)?.artwork;\n"
            "        }\n"
            "        patchData.worksNum = musicList.length;\n"
            "        // 之前这里拼好了 patchData 却没用，调用时只传了 coverImg：\n"
            "        // 删歌后歌单的歌曲数（worksNum）一直不变；而且不管封面是\n"
            "        // 不是自定义的 file:// 封面都直接覆盖，删空歌单还会把\n"
            "        // 自定义封面清成 undefined。直接传 patchData。\n"
            "        await this.updateMusicSheetBase(sheetId, patchData);",
            1,
        ),
    ])


# ---------------------------------------------------------------- P4
def fix_plugin_list_serial_install():
    _apply("src/pages/setting/settingTypes/pluginSetting/views/pluginList.tsx", [
        (
            "        let urls: string[] = [];\n"
            "        const inputUrl = text.trim();\n"
            "        if (text.endsWith(\".json\")) {\n"
            "            const jsonFile = (\n"
            "                await axios.get(inputUrl, {\n"
            "                    headers: {\n"
            "                        \"Cache-Control\": \"no-cache\",\n"
            "                        Pragma: \"no-cache\",\n"
            "                        Expires: \"0\",\n"
            "                    },\n"
            "                })\n"
            "            ).data;",
            "        let urls: string[] = [];\n"
            "        const inputUrl = text.trim();\n"
            "        // 之前用没 trim 的 text 判 .json：粘贴的链接带个空格就走错分支。\n"
            "        if (inputUrl.endsWith(\".json\")) {\n"
            "            const jsonFile = (\n"
            "                await axios.get(inputUrl, {\n"
            "                    // 之前没设 timeout：订阅 JSON 挂起就一直转圈，没任何反馈。\n"
            "                    timeout: 30000,\n"
            "                    headers: {\n"
            "                        \"Cache-Control\": \"no-cache\",\n"
            "                        Pragma: \"no-cache\",\n"
            "                        Expires: \"0\",\n"
            "                    },\n"
            "                })\n"
            "            ).data;",
            1,
        ),
        (
            "            urls = (jsonFile?.plugins ?? []).map((_: any) => _.url);\n"
            "        } else {\n"
            "            urls = [inputUrl];\n"
            "        }\n"
            "        return await Promise.all(\n"
            "            urls.map(url =>\n"
            "                PluginManager.installPluginFromUrl(url, {\n"
            "                    notCheckVersion: Config.getConfig(\n"
            "                        \"basic.notCheckPluginVersion\",\n"
            "                    ),\n"
            "                }),\n"
            "            ),\n"
            "        );",
            "            urls = (jsonFile?.plugins ?? [])\n"
            "                .map((_: any) => _.url)\n"
            "                .filter(\n"
            "                    (u: any): u is string =>\n"
            "                        typeof u === \"string\" && u.length > 0,\n"
            "                );\n"
            "        } else {\n"
            "            urls = [inputUrl];\n"
            "        }\n"
            "        // 必须串行装：installPluginFromUrl 内部先快照列表、再整体写回，\n"
            "        // Promise.all 并发装多个，后写回的会丢掉先装好的插件——\n"
            "        // 备份恢复在 backup.ts 里已经改成串行，这里是同一个坑。\n"
            "        const results: IInstallPluginResult[] = [];\n"
            "        for (const url of urls) {\n"
            "            results.push(\n"
            "                await PluginManager.installPluginFromUrl(url, {\n"
            "                    notCheckVersion: Config.getConfig(\n"
            "                        \"basic.notCheckPluginVersion\",\n"
            "                    ),\n"
            "                }),\n"
            "            );\n"
            "        }\n"
            "        return results;",
            1,
        ),
    ])


if __name__ == "__main__":
    fix_downloader()
    fix_backup()
    fix_plugin_manager()
    fix_save_to_files()
    fix_backup_setting()
    fix_schedule_close()
    fix_music_sheet_remove()
    fix_plugin_list_serial_install()
    print("fix-run70 applied: all edits done")
