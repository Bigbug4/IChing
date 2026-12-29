# -*- coding: utf-8 -*-
"""桌面音频管理器：短音效（QtMultimedia QSoundEffect）+ 中文朗读（Windows SAPI5）。

设计要点：
- 音效资产与 Android 端共用 `src/iching/ui/resources/audio/*.wav`。
- 朗读通过 stdlib ctypes 直连 SAPI5 SpVoice，零新增第三方依赖，离线可用；
  中文语音包由 Windows 系统提供，缺失时优雅降级并返回明确提示。
- 所有对外调用均捕获异常并降级为「静音」，绝不影响起卦/解卦主流程。
- COM 对象在 GUI 线程创建与销毁，避免跨线程 COM 公寓问题。
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from pathlib import Path
from typing import Any, Callable, Optional

from PySide6.QtCore import QUrl
from PySide6.QtMultimedia import QSoundEffect

from ...services.settings import SettingsService

AUDIO_DIR = Path(__file__).resolve().parents[1] / "resources" / "audio"
SOUND_NAMES = ("intro", "coin_a", "coin_b", "line_static", "line_moving", "complete")

# 与桌面/安卓动画时间轴一致的音效事件表（相对动画开始的毫秒偏移）
INTRO_MS = 780
TOSS_MS = 1450
FLIP_MS = 780
TOTAL_TOSS_MS = 6 * TOSS_MS
AUDIO_EVENTS: tuple[tuple[int, str], ...] = (
    (0, "intro"),
    *[
        event
        for i in range(6)
        for event in (
            (INTRO_MS + i * TOSS_MS + 120, "coin_a" if i % 2 == 0 else "coin_b"),
            (INTRO_MS + i * TOSS_MS + FLIP_MS, "__line__"),
        )
    ],
    (INTRO_MS + TOTAL_TOSS_MS, "complete"),
)


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


def _guid(text: str) -> _GUID:
    a, b, c, d, e = text.strip("{}").split("-")
    raw = bytes.fromhex(d + e)
    return _GUID(int(a, 16), int(b, 16), int(c, 16), (ctypes.c_ubyte * 8)(*raw))


_CLSID_SPOUT = _guid("96749377-3391-11D2-9EE3-00C04F797396")
_IID_IDISPATCH = _guid("00020400-0000-0000-C000-000000000046")

_VT_I4 = 3
_VT_BSTR = 8
_VT_DISPATCH = 9
_VT_UNKNOWN = 13
_DISPATCH_METHOD = 1
_DISPATCH_PROPERTYGET = 2
_DISPATCH_PROPERTYPUT = 4
_DISPATCH_PROPERTYPUTREF = 8
_DISPID_PROPERTYPUT = -3
_DISPID_NEWENUM = -4
_SVSF_ASYNC = 1
_SVSF_PURGE_BEFORE_SPEAK = 2


class _VARIANT(ctypes.Structure):
    _fields_ = [
        ("vt", wintypes.WORD),
        ("r1", wintypes.WORD),
        ("r2", wintypes.WORD),
        ("r3", wintypes.WORD),
        ("val", ctypes.c_void_p),
        ("pad", ctypes.c_void_p),
    ]


class _DISPPARAMS(ctypes.Structure):
    _fields_ = [
        ("rgvarg", ctypes.POINTER(_VARIANT)),
        ("rgdispidNamedArgs", ctypes.POINTER(ctypes.c_long)),
        ("cArgs", wintypes.UINT),
        ("cNamedArgs", wintypes.UINT),
    ]


class _IDispatchVtbl(ctypes.Structure):
    _fields_ = [
        ("QueryInterface", ctypes.c_void_p),
        ("AddRef", ctypes.c_void_p),
        ("Release", ctypes.c_void_p),
        ("GetTypeInfoCount", ctypes.c_void_p),
        ("GetTypeInfo", ctypes.c_void_p),
        ("GetIDsOfNames", ctypes.c_void_p),
        ("Invoke", ctypes.c_void_p),
    ]


class _IDispatch(ctypes.Structure):
    _fields_ = [("lpVtbl", ctypes.POINTER(_IDispatchVtbl))]


class _IEnumVARIANTVtbl(ctypes.Structure):
    _fields_ = [
        ("QueryInterface", ctypes.c_void_p),
        ("AddRef", ctypes.c_void_p),
        ("Release", ctypes.c_void_p),
        ("Next", ctypes.c_void_p),
        ("Skip", ctypes.c_void_p),
        ("Reset", ctypes.c_void_p),
        ("Clone", ctypes.c_void_p),
    ]


class _IEnumVARIANT(ctypes.Structure):
    _fields_ = [("lpVtbl", ctypes.POINTER(_IEnumVARIANTVtbl))]


_GET_IDS = ctypes.WINFUNCTYPE(
    ctypes.c_long, ctypes.POINTER(_IDispatch), ctypes.POINTER(_GUID),
    ctypes.POINTER(ctypes.c_wchar_p), wintypes.UINT, wintypes.LCID, ctypes.POINTER(ctypes.c_long),
)
_INVOKE = ctypes.WINFUNCTYPE(
    ctypes.c_long, ctypes.POINTER(_IDispatch), ctypes.c_long, ctypes.POINTER(_GUID),
    wintypes.LCID, wintypes.WORD, ctypes.POINTER(_DISPPARAMS), ctypes.POINTER(_VARIANT),
    ctypes.c_void_p, ctypes.POINTER(wintypes.UINT),
)
_ENUM_NEXT = ctypes.WINFUNCTYPE(
    ctypes.c_long, ctypes.POINTER(_IEnumVARIANT), wintypes.ULONG,
    ctypes.POINTER(_VARIANT), ctypes.POINTER(wintypes.ULONG),
)
_RELEASE = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.POINTER(_IDispatch))


class _ComError(RuntimeError):
    pass


class _ComDispatch:
    """最小 IDispatch 封装，仅供 SAPI5 SpVoice 使用。"""

    def __init__(self, ptr: ctypes.c_void_p, oleaut32: Any) -> None:
        self.ptr = ptr
        self._oleaut32 = oleaut32
        oleaut32.SysAllocString.argtypes = [ctypes.c_wchar_p]
        oleaut32.SysAllocString.restype = ctypes.c_void_p
        oleaut32.SysFreeString.argtypes = [ctypes.c_void_p]
        oleaut32.SysFreeString.restype = None
        self._obj = ctypes.cast(ptr, ctypes.POINTER(_IDispatch))
        self._dispid_cache: dict[str, int] = {}

    def _dispid(self, name: str) -> int:
        if name in self._dispid_cache:
            return self._dispid_cache[name]
        arr = (ctypes.c_wchar_p * 1)(name)
        dispid = ctypes.c_long()
        fn = _GET_IDS(self._obj.contents.lpVtbl.contents.GetIDsOfNames)
        hr = fn(self._obj, ctypes.byref(_IID_IDISPATCH), arr, 1, 0, ctypes.byref(dispid))
        if hr < 0:
            raise _ComError(f"GetIDsOfNames({name}) failed: {hex(hr)}")
        self._dispid_cache[name] = dispid.value
        return dispid.value

    def _make_variant(self, arg: Any) -> tuple[_VARIANT, Optional[ctypes.c_void_p]]:
        variant = _VARIANT()
        bstr = None
        if isinstance(arg, str):
            bstr = ctypes.c_void_p(self._oleaut32.SysAllocString(arg))
            variant.vt = _VT_BSTR
            variant.val = bstr.value
        elif isinstance(arg, int):
            variant.vt = _VT_I4
            variant.val = ctypes.c_void_p(arg & 0xFFFFFFFF)
        elif isinstance(arg, ctypes.c_void_p):
            variant.vt = _VT_DISPATCH
            variant.val = arg.value
        else:
            raise _ComError(f"不支持的 COM 参数类型: {type(arg)}")
        return variant, bstr

    def invoke(self, name: str, *args: Any, propget: bool = False, propput: bool = False) -> Any:
        if propput and any(isinstance(arg, ctypes.c_void_p) for arg in args):
            flags = _DISPATCH_PROPERTYPUTREF
        elif propput:
            flags = _DISPATCH_PROPERTYPUT
        else:
            flags = _DISPATCH_PROPERTYGET if propget else _DISPATCH_METHOD
        dispid = _DISPID_NEWENUM if name == "__newenum__" else self._dispid(name)
        variants: list[_VARIANT] = []
        bstrs: list[ctypes.c_void_p] = []
        named = (ctypes.c_long * 1)(_DISPID_PROPERTYPUT)
        for arg in reversed(args):
            variant, bstr = self._make_variant(arg)
            variants.append(variant)
            if bstr is not None:
                bstrs.append(bstr)
        arr = (_VARIANT * len(variants))(*variants) if variants else None
        named_ptr = ctypes.cast(named, ctypes.POINTER(ctypes.c_long)) if propput else None
        params = _DISPPARAMS(arr, named_ptr, len(variants), 1 if propput else 0)
        result = _VARIANT()
        fn = _INVOKE(self._obj.contents.lpVtbl.contents.Invoke)
        try:
            hr = fn(self._obj, dispid, None, 0, flags, ctypes.byref(params), ctypes.byref(result), None, None)
            if hr < 0:
                raise _ComError(f"Invoke({name}) failed: {hex(hr)}")
            if result.vt == _VT_BSTR and result.val:
                text = ctypes.wstring_at(result.val)
                self._oleaut32.SysFreeString(ctypes.c_void_p(result.val))
                return text
            if result.vt == _VT_I4:
                return ctypes.c_int32(result.val & 0xFFFFFFFF).value
            if result.vt in (_VT_DISPATCH, _VT_UNKNOWN) and result.val:
                return ctypes.c_void_p(result.val)
            return None
        finally:
            for bstr in bstrs:
                self._oleaut32.SysFreeString(bstr)

    def release(self) -> None:
        if self.ptr.value:
            fn = _RELEASE(self._obj.contents.lpVtbl.contents.Release)
            fn(self._obj)
            self.ptr.value = None


class _SapiSpeechEngine:
    """Windows SAPI5 SpVoice 封装（异步朗读、可立即停止、可枚举系统语音）。"""

    def __init__(self) -> None:
        self._ole32 = ctypes.windll.ole32
        self._oleaut32 = ctypes.windll.oleaut32
        self._co_initialized = False
        self._voice: Optional[_ComDispatch] = None
        try:
            hr = self._ole32.CoInitializeEx(None, 0)  # COINIT_APARTMENTTHREADED
            if hr == 0 or hr == 0x00000001:  # S_OK / S_FALSE（已初始化）
                self._co_initialized = True
            ptr = ctypes.c_void_p()
            hr = self._ole32.CoCreateInstance(
                ctypes.byref(_CLSID_SPOUT), None, 1, ctypes.byref(_IID_IDISPATCH), ctypes.byref(ptr)
            )
            if hr < 0 or not ptr.value:
                raise _ComError(f"CoCreateInstance(SpVoice) failed: {hex(hr)}")
            self._voice = _ComDispatch(ptr, self._oleaut32)
        except Exception:
            self.close()
            raise

    @property
    def available(self) -> bool:
        return self._voice is not None

    def voices(self) -> list[tuple[str, int]]:
        """返回 [(语音名称, 语言 LCID), ...]；中文简体 LCID 为 804 (0x324)。"""
        assert self._voice is not None
        tokens = self._voice.invoke("GetVoices", "", "")
        if not tokens:
            return []
        token_coll = _ComDispatch(tokens, self._oleaut32)
        try:
            enum_ptr = token_coll.invoke("__newenum__", propget=True)
            if not enum_ptr:
                return []
            enum = ctypes.cast(enum_ptr, ctypes.POINTER(_IEnumVARIANT))
            next_fn = _ENUM_NEXT(enum.contents.lpVtbl.contents.Next)
            out: list[tuple[str, int]] = []
            var = _VARIANT()
            fetched = wintypes.ULONG()
            while next_fn(enum, 1, ctypes.byref(var), ctypes.byref(fetched)) == 0 and fetched.value == 1:
                if var.vt in (_VT_DISPATCH, _VT_UNKNOWN) and var.val:
                    tok = _ComDispatch(ctypes.c_void_p(var.val), self._oleaut32)
                    try:
                        desc = str(tok.invoke("GetDescription") or "")
                        lang = tok.invoke("GetAttribute", "Language") or 0
                        out.append((desc, int(lang)))
                    finally:
                        tok.release()
                var = _VARIANT()
            return out
        finally:
            token_coll.release()

    def set_voice(self, name: str) -> bool:
        assert self._voice is not None
        tokens = self._voice.invoke("GetVoices", "", "")
        if not tokens:
            return False
        coll = _ComDispatch(tokens, self._oleaut32)
        try:
            count = int(coll.invoke("Count", propget=True) or 0)
            for index in range(count):
                token_ptr = coll.invoke("Item", index)
                if not token_ptr:
                    continue
                tok = _ComDispatch(token_ptr, self._oleaut32)
                try:
                    if str(tok.invoke("GetDescription") or "") == name:
                        self._voice.invoke("Voice", token_ptr, propput=True)
                        return True
                finally:
                    tok.release()
            return False
        finally:
            coll.release()

    def speak(self, text: str, rate: float = 1.0, voice: str = "") -> None:
        assert self._voice is not None
        # SAPI5 语速为 -10..10，1.0 对应 0
        sapi_rate = max(-10, min(10, round((rate - 1.0) * 10)))
        self._voice.invoke("Rate", sapi_rate, propput=True)
        if voice:
            self.set_voice(voice)
        self._voice.invoke("Speak", text, _SVSF_ASYNC)

    def stop(self) -> None:
        if self._voice is not None:
            try:
                self._voice.invoke("Speak", "", _SVSF_ASYNC | _SVSF_PURGE_BEFORE_SPEAK)
            except _ComError:
                pass

    def close(self) -> None:
        if self._voice is not None:
            self._voice.release()
            self._voice = None
        if self._co_initialized:
            self._ole32.CoUninitialize()
            self._co_initialized = False


class SoundEffects:
    """短音效播放器：预加载 QSoundEffect，失败时自动静音。"""

    def __init__(self, settings: SettingsService) -> None:
        self._settings = settings
        self._effects: dict[str, QSoundEffect] = {}
        self.available = False
        try:
            for name in SOUND_NAMES:
                path = AUDIO_DIR / f"{name}.wav"
                if not path.is_file():
                    continue
                effect = QSoundEffect()
                effect.setSource(QUrl.fromLocalFile(str(path)))
                effect.setVolume(settings.sfx_volume)
                self._effects[name] = effect
            self.available = bool(self._effects)
        except Exception:
            self._effects.clear()
            self.available = False

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(self._effects)

    def set_volume(self, volume: float) -> None:
        for effect in self._effects.values():
            effect.setVolume(max(0.0, min(1.0, float(volume))))

    def play(self, name: str) -> None:
        if not self._settings.sound_enabled:
            return
        effect = self._effects.get(name)
        if effect is None:
            return
        try:
            effect.stop()
            effect.play()
        except Exception:
            pass

    def stop_all(self) -> None:
        for effect in self._effects.values():
            try:
                effect.stop()
            except Exception:
                pass

    def close(self) -> None:
        self.stop_all()
        self._effects.clear()


class AudioManager:
    """桌面音频统一入口：音效与朗读互斥管理、生命周期停止、配置同步。"""

    def __init__(self, settings: SettingsService) -> None:
        self.settings = settings
        self.sounds = SoundEffects(settings)
        self._speech: Optional[_SapiSpeechEngine] = None
        self._speech_enabled = False
        self.speaking = False
        self.last_error: Optional[str] = None
        self.refresh_settings()

    def refresh_settings(self) -> None:
        self.sounds.set_volume(self.settings.sfx_volume)
        if self._speech_enabled:
            self._speech.stop()

    @property
    def speech_available(self) -> bool:
        return self._ensure_speech() is not None and bool(self._chinese_voices())

    def _chinese_voices(self) -> list[str]:
        engine = self._ensure_speech()
        if engine is None:
            return []
        try:
            # 0x324 = 804 = zh-CN；0x404 = zh-TW；0x304 = zh-HK
            return [name for name, lang in engine.voices() if lang in (0x324, 0x404, 0x304, 0x804)]
        except Exception:
            return []

    def voice_names(self) -> list[str]:
        return self._chinese_voices()

    def _ensure_speech(self) -> Optional[_SapiSpeechEngine]:
        if self._speech is not None:
            return self._speech
        try:
            self._speech = _SapiSpeechEngine()
        except Exception as exc:  # Windows 以外平台或 SAPI 不可用
            self.last_error = f"系统语音不可用: {exc}"
            self._speech = None
        return self._speech

    def play_sound(self, name: str) -> None:
        self.sounds.play(name)

    def stop_sounds(self) -> None:
        self.sounds.stop_all()

    def play_timeline(self, line_values: Optional[list[int]] = None) -> list[tuple[int, str]]:
        """按动画时间轴注册一次性音效；返回实际事件表供测试核对。"""
        scheduled: list[tuple[int, str]] = []
        values = line_values or []
        for offset, name in AUDIO_EVENTS:
            if name == "__line__":
                idx = min(5, max(0, (offset - INTRO_MS) // TOSS_MS))
                moving = idx < len(values) and values[idx] in (6, 9)
                scheduled.append((offset, "line_moving" if moving else "line_static"))
            else:
                scheduled.append((offset, name))
        return scheduled

    def speak_script(self, script: dict[str, Any]) -> bool:
        """顺序朗读朗读稿；返回 False 时 last_error 给出可读原因。"""
        self.stop_all()
        engine = self._ensure_speech()
        if engine is None or not engine.available:
            self.last_error = "当前系统不支持语音朗读（Windows SAPI5 不可用）"
            return False
        try:
            chinese = self._chinese_voices()
            if not chinese:
                self.last_error = "系统未安装中文语音包，请在 Windows 设置 → 时间和语言 → 语音中安装"
                return False
            voice = self.settings.speech_voice
            if voice and voice not in chinese:
                voice = ""
            parts = [str(item.get("text", "")).strip() for item in script.get("segments", [])]
            text = " ".join(p for p in parts if p)
            if not text:
                self.last_error = "没有可朗读的内容"
                return False
            engine.speak(text, self.settings.speech_rate, voice)
            self._speech_enabled = True
            self.speaking = True
            self.last_error = None
            return True
        except Exception as exc:
            self.last_error = f"朗读失败: {exc}"
            self.speaking = False
            return False

    def stop_speech(self) -> None:
        self._speech_enabled = False
        self.speaking = False
        if self._speech is not None:
            self._speech.stop()

    def stop_all(self) -> None:
        self.stop_sounds()
        self.stop_speech()

    def close(self) -> None:
        self.stop_all()
        self.sounds.close()
        if self._speech is not None:
            self._speech.close()
            self._speech = None


def describe_audio_state(manager: AudioManager) -> str:
    """设置页展示用的一行状态说明。"""
    if not manager.sounds.available:
        return "音效资源不可用，已自动静音"
    voices = manager.voice_names()
    if not voices:
        return "音效可用；未检测到中文系统语音包，朗读需先在 Windows 中安装"
    return f"音效可用；检测到 {len(voices)} 个中文系统语音"
