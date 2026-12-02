import { TrackPlayerEvents } from "@/core.defination/trackPlayer";
import TrackPlayer from "@/core/trackPlayer";
import NativeUtils from "@/native/utils";
import { atom, getDefaultStore, useAtomValue } from "jotai";
import { useEffect, useRef, useState } from "react";
import { Platform } from "react-native";
import BackgroundTimer from "react-native-background-timer";


const deadlineAtom = atom<number | null>(null);
const closeAfterPlayEndAtom = atom(false);

let timerId: any;

/** 到点后挂上的“播完当前歌再关”监听。只响一次，响完自摘；
 * 取消定时 / 重设倒计时 / 关掉开关时也要先摘掉，否则取消了
 * 还会在切歌时关掉 App（Android），或每次切歌都 reset（iOS）。 */
let playEndHandler: (() => void) | null = null;

function armPlayEndHandler() {
    disarmPlayEndHandler();
    playEndHandler = () => {
        disarmPlayEndHandler();
        exitApp();
    };
    TrackPlayer.on(TrackPlayerEvents.PlayEnd, playEndHandler);
}

function disarmPlayEndHandler() {
    if (playEndHandler) {
        TrackPlayer.off(TrackPlayerEvents.PlayEnd, playEndHandler);
        playEndHandler = null;
    }
}


async function exitApp() {
    await TrackPlayer.reset();
    // iOS 不允许程序主动退出：定时到点只需停止播放
    if (Platform.OS === "ios") {
        return;
    }
    NativeUtils.exitApp();
}

function setScheduleClose(deadline: number | null) {
    getDefaultStore().set(deadlineAtom, deadline);
    timerId && BackgroundTimer.clearTimeout(timerId);
    // 不管是取消还是重设，先摘掉上次挂的监听：之前这里只清 timer，
    // 播完再关的监听留着，取消后切歌还是会关 App。
    disarmPlayEndHandler();
    if (deadline && deadline > Date.now()) {
        timerId = BackgroundTimer.setTimeout(async () => {
            const playAfterEnd = getDefaultStore().get(closeAfterPlayEndAtom);
            if (playAfterEnd) {
                armPlayEndHandler();
            } else {
                exitApp();
            }

        }, deadline - Date.now());
    } else {
        if (timerId) {
            BackgroundTimer.clearTimeout(timerId);
        }
        timerId = null;
    }
}

function setCloseAfterPlayEnd(closeAfterPlayEnd: boolean) {
    if (!closeAfterPlayEnd) {
        // 边界条件：如果倒计时结束后，Trackplayer停止播放前，取消了修改
        disarmPlayEndHandler();
    }
    getDefaultStore().set(closeAfterPlayEndAtom, closeAfterPlayEnd);
}

function useScheduleCloseCountDown() {
    const deadline = useAtomValue(deadlineAtom);

    const [countDown, setCountDown] = useState(
        deadline ? deadline - Date.now() : null);

    const intervalRef = useRef<any>();

    useEffect(() => {
        // deadline改变时，更新定时器
        // 清除原有的定时器
        intervalRef.current && clearInterval(intervalRef.current);
        intervalRef.current = null;

        // 清空定时
        if (!deadline || deadline <= Date.now()) {
            setCountDown(null);
            return;
        } else {
            // 更新倒计时
            setCountDown(Math.max(deadline - Date.now(), 0) / 1000);
            intervalRef.current = setInterval(() => {
                setCountDown(Math.max(deadline - Date.now(), 0) / 1000);
            }, 1000);
        }

        return () => {
            // 清除定时器
            intervalRef.current && clearInterval(intervalRef.current);
            intervalRef.current = null;
        };
    }, [deadline]);

    return countDown;
}


const useCloseAfterPlayEnd = () => useAtomValue(closeAfterPlayEndAtom);


export { setScheduleClose, useScheduleCloseCountDown, setCloseAfterPlayEnd, useCloseAfterPlayEnd };
