#!/usr/bin/env python3
"""fix-run61: user phone-test findings on #60 (2026-11-28) — audit fix.

User reports (testing #60; island deferred to next version — device
signing issue, user will redo signing):
  1. BLACK BAR STILL THERE — the bottom safe-area strip. run58 removed
     it in 9 PANEL files, but the two main PAGES still add bottom
     padding: Home edges=["top","bottom"], MusicDetail edges=["bottom"].
     That strip is the visible bar. Fix: drop "bottom" from both pages
     (same directive as run58, applied to the pages it missed).
  2. BACKUP RESTORE DOESN'T ADD THEM ALL — restoring a backup file
     finishes fast and leaves plugins missing, with no visible reason
     (failures only went to console.warn). Two contributors:
     (a) installPluginFromUrl used axios.get with NO explicit timeout,
         so it relied on the global default; make it an explicit 30s
         so slow plugin URLs get the full window instead of failing
         fast. (b) the alreadyInstalled snapshot was taken once before
         the loop and never refreshed, so plugins installed earlier in
         the same restore weren't recognised. (c) failures were
         invisible — the restore now reports a visible summary.
  3. TIMEOUT IS 5s, NOT 30s — user: "之前三十秒，现在五秒，改一下".
     The global axios default IS 30000, but installPluginFromUrl never
     set it explicitly. Fix (1a) makes the 30s explicit on the install
     request itself, so it holds regardless of the global default.
  4. TAP SEARCH STILL FLASHES (safe area) — the search page wrapper
     had NO backgroundColor (transparent), so during the navigation
     transition the underlying screen/default background shows through
     as a flash. Fix: give the search page wrapper an explicit theme
     pageBackground. Top padding already uses the stable 59-floor hook.

Audit (same-type): checked all other SafeAreaView edges= uses for a
bottom strip, and all other axios.get calls for a missing timeout.
Home + MusicDetail were the only pages still adding bottom padding.
installPluginFromUrl was the only network fetch in the restore path
without an explicit timeout. The deprecated-lyric 3s timeout is
intentional (a best-effort fallback) — left alone.

Island testing is DEFERRED by the user to the next version (signing);
nothing island-related is touched here.
"""

import sys

REPLACEMENTS = [
    # ---- 1. installPluginFromUrl: explicit 30s timeout ----
    (
        "src/core/pluginManager/index.ts",
        "            const funcCode = (\n"
        "                await axios.get(url, {\n"
        "                    headers: {\n"
        "                        \"Cache-Control\": \"no-cache\",\n"
        "                        Pragma: \"no-cache\",\n"
        "                        Expires: \"0\",\n"
        "                    },\n"
        "                })\n"
        "            ).data;",
        "            // 插件安装必须等满 30 秒：慢源（GitHub/jsdelivr）在弱网下\n"
        "            // 几秒就失败会导致备份恢复丢插件；不要依赖全局默认值。\n"
        "            const funcCode = (\n"
        "                await axios.get(url, {\n"
        "                    timeout: 30000,\n"
        "                    headers: {\n"
        "                        \"Cache-Control\": \"no-cache\",\n"
        "                        Pragma: \"no-cache\",\n"
        "                        Expires: \"0\",\n"
        "                    },\n"
        "                })\n"
        "            ).data;",
    ),
    # ---- 2a. backup.ts: drop the stale pre-loop snapshot ----
    (
        "src/core/backup.ts",
        "    const validPlugins = PluginManager.getEnabledPlugins();\n"
        "    const resumeResults: Array<{",
        "    const resumeResults: Array<{",
    ),
    # ---- 2b. backup.ts: refresh the installed list each iteration ----
    (
        "src/core/backup.ts",
        "        // 安装失败重试一次（临时网络抖动很常见），两次都失败才记失败。\n"
        "        let lastError: any = null;",
        "        // 每轮都重新取一次已装列表：本轮刚装好的插件，后面再遇到\n"
        "        // 同源条目要认出来，否则快照是旧的会重复装/误判。\n"
        "        const validPlugins = PluginManager.getEnabledPlugins();\n"
        "        // 安装失败重试一次（临时网络抖动很常见），两次都失败才记失败。\n"
        "        let lastError: any = null;",
    ),
    # ---- 2c. backupSetting: visible restore summary (local file) ----
    (
        "src/pages/setting/settingTypes/backupSetting.tsx",
        "                    onResolve(_, hideDialog) {\n"
        "                        Toast.success(t(\"toast.resumeSuccess\"));\n"
        "                        hideDialog();\n"
        "                        resolve(true);\n"
        "                    },",
        "                    onResolve(results, hideDialog) {\n"
        "                        // 恢复结果里带 srcUrl 的是插件安装结果；有失败就\n"
        "                        // 明说，别只报成功让用户以为全加上了。\n"
        "                        const pluginResults = (\n"
        "                            Array.isArray(results) ? results : []\n"
        "                        ).filter(\n"
        "                            (r: any) => r && typeof r.srcUrl === \"string\",\n"
        "                        );\n"
        "                        const failed = pluginResults.filter(\n"
        "                            (r: any) => !r.success,\n"
        "                        );\n"
        "                        if (failed.length > 0) {\n"
        "                            Toast.warn(\n"
        "                                `插件恢复：${pluginResults.length - failed.length} 成功，${failed.length} 失败（${failed[0]?.srcUrl ?? \"\"} 等）`,\n"
        "                            );\n"
        "                        } else {\n"
        "                            Toast.success(t(\"toast.resumeSuccess\"));\n"
        "                        }\n"
        "                        hideDialog();\n"
        "                        resolve(true);\n"
        "                    },",
    ),
    # ---- 3. Home page: drop the bottom safe-area strip ----
    # (注释必须放在 SafeAreaView 内部作子元素；放在 return(...) 里根元素
    # 之前会让 return 出现两个顶层表达式，JSX 报错。)
    (
        "src/pages/home/index.tsx",
        "        <SafeAreaView edges={[\"top\", \"bottom\"]} style={styles.appWrapper}>\n"
        "            <HomeStatusBar />",
        "        <SafeAreaView edges={[\"top\"]} style={styles.appWrapper}>\n"
        "            {/* 底部安全区不留边：留边会在 MusicBar 下方留一条可见的条带（黑条）。\n"
        "                与 run58 面板去底边一致；胶囊 MusicBar 自带 marginBottom，\n"
        "                内容不会贴到底边。 */}\n"
        "            <HomeStatusBar />",
    ),
    # ---- 4. MusicDetail page: drop the bottom safe-area strip ----
    (
        "src/pages/musicDetail/index.tsx",
        "            <SafeAreaView edges={[\"bottom\"]} style={[globalStyle.fwflex1, { paddingTop: topInset }]}>",
        "            {/* 底部安全区不留边（同 Home）：留边会在播放控制下方留一条可见的条带。\n"
        "                Background 已铺满全屏，底边直接透出主题背景+模糊封面。 */}\n"
        "            <SafeAreaView edges={[]} style={[globalStyle.fwflex1, { paddingTop: topInset }]}>",
    ),
    # ---- 5a. searchPage: import useColors for an explicit background ----
    (
        "src/pages/searchPage/index.tsx",
        "import { useI18N } from \"@/core/i18n\";\n"
        "import useStableTopInset from \"@/hooks/useStableTopInset\";",
        "import { useI18N } from \"@/core/i18n\";\n"
        "import useStableTopInset from \"@/hooks/useStableTopInset\";\n"
        "import useColors from \"@/hooks/useColors\";",
    ),
    # ---- 5b. searchPage: read theme colors ----
    (
        "src/pages/searchPage/index.tsx",
        "    const { t } = useI18N();\n"
        "    const topInset = useStableTopInset();",
        "    const { t } = useI18N();\n"
        "    const topInset = useStableTopInset();\n"
        "    const colors = useColors();",
    ),
    # ---- 5c. searchPage: explicit theme background (no transparent flash) ----
    # (注释放在 SafeAreaView 内部作子元素；放在 return(...) 里根元素之前
    # 会让 return 出现两个顶层表达式，JSX 报错。)
    (
        "src/pages/searchPage/index.tsx",
        "        <SafeAreaView edges={[]} style={[style.wrapper, { paddingTop: topInset }]}>",
        "        <SafeAreaView\n"
        "            edges={[]}\n"
        "            style={[\n"
        "                style.wrapper,\n"
        "                {\n"
        "                    paddingTop: topInset,\n"
        "                    backgroundColor: colors?.pageBackground ?? \"#fafafa\",\n"
        "                },\n"
        "            ]}>\n"
        "            {/* 外层必须有不透明的主题背景：之前是透明的，转场时底层/默认背景\n"
        "                透出来就是一次闪屏；顶部 padding 已用 59 保底的稳定值。 */}",
    ),
]


def main() -> int:
    failures = []
    for path, old, new in REPLACEMENTS:
        try:
            with open(path, "rb") as f:
                raw = f.read()
        except FileNotFoundError:
            failures.append(f"{path}: file not found")
            continue
        # 保留原始换行：CRLF 文件先归一化成 LF 再匹配，写回时还原 CRLF，
        # 否则整文件会被重写成 LF、diff 暴涨（backupSetting.tsx 就是 CRLF）。
        is_crlf = b"\r\n" in raw
        content = raw.decode("utf-8").replace("\r\n", "\n")
        count = content.count(old)
        if count != 1:
            failures.append(f"{path}: expected 1 match, found {count}")
            continue
        content = content.replace(old, new)
        if is_crlf:
            content = content.replace("\n", "\r\n")
        with open(path, "wb") as f:
            f.write(content.encode("utf-8"))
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
