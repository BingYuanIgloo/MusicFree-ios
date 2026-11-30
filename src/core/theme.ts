import Config from "@/core/appConfig";
import { Appearance } from "react-native";

import { DarkTheme as _DarkTheme, DefaultTheme as _DefaultTheme } from "@react-navigation/native";
import { GlobalState } from "@/utils/stateMapper";
import { CustomizedColors } from "@/hooks/useColors";
import Color from "color";

export const lightTheme = {
    id: "p-light",
    ..._DefaultTheme,
    colors: {
        ..._DefaultTheme.colors,
        // Coda remodel: iOS-native system palette (light #F2F2F7 bg,
        // white cards, #007AFF accent, hairline borders).
        background: "#F2F2F7",
        text: "#000000",
        textSecondary: "#8E8E93",
        primary: "#007AFF",
        pageBackground: "#F2F2F7",
        shadow: "#000",
        appBar: "#F2F2F7",
        appBarText: "#000000",
        musicBar: "#FFFFFF",
        musicBarText: "#000000",
        divider: "rgba(0,0,0,0.1)",
        listActive: "rgba(0,0,0,0.1)", // 在手机上表现是ripple
        mask: "rgba(51,51,51,0.2)",
        backdrop: "#FFFFFF",
        tabBar: "#F2F2F7",
        placeholder: "rgba(128,128,128,0.12)",
        success: "#08A34C",
        danger: "#FC5F5F",
        info: "#0A95C8",
        card: "#FFFFFF",
        notification: "#FFFFFF",
    },
};

export const darkTheme = {
    id: "p-dark",
    ..._DarkTheme,
    colors: {
        ..._DarkTheme.colors,
        // Coda remodel: iOS-native system palette (dark #000 bg,
        // #1C1C1E cards, #0A84FF dark system blue accent).
        background: "#000000",
        text: "#FFFFFF",
        textSecondary: "#8E8E93",
        primary: "#0A84FF",
        pageBackground: "#000000",
        shadow: "#999",
        appBar: "#000000",
        appBarText: "#FFFFFF",
        musicBar: "#1C1C1E",
        musicBarText: "#FFFFFF",
        divider: "rgba(255,255,255,0.1)",
        listActive: "rgba(255,255,255,0.1)", // 在手机上表现是ripple
        mask: "rgba(33,33,33,0.8)",
        backdrop: "#1C1C1E",
        tabBar: "#000000",
        placeholder: "rgba(128,128,128,0.12)",
        success: "#08A34C",
        danger: "#FC5F5F",
        info: "#0A95C8",
        card: "#1C1C1E",
        notification: "#1C1C1E",
    },
};

interface IBackgroundInfo {
    url?: string;
    blur?: number;
    opacity?: number;
}

const themeStore = new GlobalState(lightTheme);
const backgroundStore = new GlobalState<IBackgroundInfo | null>(null);

function setup() {
    const currentTheme = Config.getConfig("theme.selectedTheme") ?? "p-light";

    if (currentTheme === "p-dark") {
        themeStore.setValue(darkTheme);
    } else if (currentTheme === "p-light") {
        themeStore.setValue(lightTheme);
    } else {
        // 自定义主题的颜色来自 MMKV（用户上次存的），可能是旧
        // 版本存下的不完整对象：直接整个塞给主题，render 里
        // Color(颜色) 读到 undefined 就 throw，整个页面白屏。
        // 先按深色默认值补齐，只保留能解析成颜色的键。
        const storedColors = Config.getConfig(
            "theme.colors",
        ) as CustomizedColors | null;
        const safeColors: CustomizedColors = { ...darkTheme.colors };
        if (storedColors) {
            (Object.keys(darkTheme.colors) as Array<keyof CustomizedColors>).forEach(
                key => {
                    const value = storedColors[key];
                    if (typeof value === "string") {
                        try {
                            Color(value);
                            (safeColors as Record<string, string>)[key] = value;
                        } catch {
                            // 坏值丢弃，留默认值。
                        }
                    }
                },
            );
        }
        themeStore.setValue({
            id: currentTheme,
            dark: true,
            // @ts-ignore
            colors: safeColors,
        });
    }

    // 跟随系统：系统深浅色一切换就跟着变（之前只在开关打开那一刻
    // 读一次 Appearance.getColorScheme()，之后切系统深浅色 App 不动）。
    const applySystemScheme = () => {
        if (!Config.getConfig("theme.followSystem")) {
            return;
        }
        const scheme = Appearance.getColorScheme();
        if (scheme === "dark") {
            setTheme("p-dark");
        } else if (scheme === "light") {
            setTheme("p-light");
        }
    };
    applySystemScheme();
    Appearance.addChangeListener(() => applySystemScheme());

    const bgUrl = Config.getConfig("theme.background");
    const bgBlur = Config.getConfig("theme.backgroundBlur");
    const bgOpacity = Config.getConfig("theme.backgroundOpacity");

    backgroundStore.setValue({
        url: bgUrl,
        blur: bgBlur ?? 20,
        opacity: bgOpacity ?? 0.6,
    });
}

function setTheme(
    themeName: string,
    extra?: {
        colors?: Partial<CustomizedColors>;
        background?: IBackgroundInfo;
    },
) {
    if (themeName === "p-light") {
        themeStore.setValue(lightTheme);
    } else if (themeName === "p-dark") {
        themeStore.setValue(darkTheme);
    } else {
        themeStore.setValue({
            id: themeName,
            dark: true,
            colors: {
                ...darkTheme.colors,
                ...(extra?.colors ?? {}),
            },
        });
    }

    Config.setConfig("theme.selectedTheme", themeName);
    Config.setConfig("theme.colors", themeStore.getValue().colors);

    if (extra?.background) {
        const currentBg = backgroundStore.getValue();
        let newBg: IBackgroundInfo = {
            blur: 20,
            opacity: 0.6,
            ...(currentBg ?? {}),
            url: undefined,
        };
        if (typeof extra.background.blur === "number") {
            newBg.blur = extra.background.blur;
        }
        if (typeof extra.background.opacity === "number") {
            newBg.opacity = extra.background.opacity;
        }
        if (extra.background.url) {
            newBg.url = extra.background.url;
        }

        Config.setConfig("theme.background", newBg.url);
        Config.setConfig("theme.backgroundBlur", newBg.blur);
        Config.setConfig("theme.backgroundOpacity", newBg.opacity);

        backgroundStore.setValue(newBg);
    }
}

function setColors(colors: Partial<CustomizedColors>) {
    const currentTheme = themeStore.getValue();
    if (currentTheme.id !== "p-light" && currentTheme.id !== "p-dark") {
        const newTheme = {
            ...currentTheme,
            colors: {
                ...currentTheme.colors,
                ...colors,
            },
        };
        Config.setConfig("theme.customColors", newTheme.colors);
        Config.setConfig("theme.colors", newTheme.colors);
        themeStore.setValue(newTheme);
    }
}

function setBackground(backgroundInfo: Partial<IBackgroundInfo>) {
    const currentBackgroundInfo = backgroundStore.getValue();
    let newBgInfo = {
        ...(currentBackgroundInfo ?? {
            opacity: 0.6,
            blur: 20,
        }),
    };
    if (typeof backgroundInfo.blur === "number") {
        Config.setConfig("theme.backgroundBlur", backgroundInfo.blur);
        newBgInfo.blur = backgroundInfo.blur;
    }
    if (typeof backgroundInfo.opacity === "number") {
        Config.setConfig("theme.backgroundOpacity", backgroundInfo.opacity);
        newBgInfo.opacity = backgroundInfo.opacity;
    }
    if (backgroundInfo.url !== undefined) {
        Config.setConfig("theme.background", backgroundInfo.url);
        newBgInfo.url = backgroundInfo.url;
    }
    backgroundStore.setValue(newBgInfo);
}

const configableColorKey: Array<keyof CustomizedColors> = [
    "primary",
    "text",
    "appBar",
    "appBarText",
    "musicBar",
    "musicBarText",
    "pageBackground",
    "backdrop",
    "card",
    "placeholder",
    "tabBar",
    "notification",
];


const Theme = {
    setup,
    setTheme,
    setBackground,
    setColors,
    useTheme: themeStore.useValue,
    getTheme: themeStore.getValue,
    useBackground: backgroundStore.useValue,
    configableColorKey,
};

export default Theme;
