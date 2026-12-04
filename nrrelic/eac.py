# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis
"""Detect whether Easy Anti-Cheat protects the running game — WITHOUT touching nightreign.exe.

Live editing must never open a handle to an EAC-protected process (the attempt itself is what anti-cheat
monitors), so this check only reads:
  * the Windows service manager: EasyAntiCheat_EOS (EOS EAC) and EasyAntiCheat (older EAC) service state;
  * the process list (Toolhelp32 snapshot = names and parent PIDs only):
      - EasyAntiCheat_EOS.exe / EasyAntiCheat.exe running,
      - start_protected_game.exe (EAC bootstrapper) running, or being the parent of nightreign.exe.
The EOS service runs while a protected game runs and stops when it exits. Launching through a mod loader such as
me3 starts nightreign.exe directly, without EAC.

`collect()` gathers facts (Windows only); `evaluate()` is pure and unit-tested.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field

from .i18n import t

GAME_EXE = "nightreign.exe"
EAC_SERVICES = ("EasyAntiCheat_EOS", "EasyAntiCheat")
EAC_PROCESSES = ("easyanticheat_eos.exe", "easyanticheat.exe")
BOOTSTRAPPER = "start_protected_game.exe"
MOD_LAUNCHERS = ("me3.exe", "me3-launcher.exe", "modengine2_launcher.exe")

SERVICE_STATES = {1: "STOPPED", 2: "START_PENDING", 3: "STOP_PENDING", 4: "RUNNING",
                  5: "CONTINUE_PENDING", 6: "PAUSE_PENDING", 7: "PAUSED"}


@dataclass
class EacStatus:
    active: bool | None                 # True = EAC detected, False = not detected, None = cannot tell (non-Windows)
    reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    services: dict[str, str] = field(default_factory=dict)      # name -> state / NOT_INSTALLED / UNKNOWN(err)
    eac_processes: list[str] = field(default_factory=list)
    game_pid: int | None = None
    game_parent: str | None = None
    mod_launcher: str | None = None

    def report(self) -> str:
        lines = [t("EAC 偵測：{state}", state=t("偵測到 EAC") if self.active else
                   (t("未偵測到 EAC") if self.active is False else t("無法判斷（非 Windows）")))]
        lines += [f"  - {r}" for r in self.reasons]
        lines += [f"  ⚠ {w}" for w in self.warnings]
        for name, state in self.services.items():
            lines.append(t("  服務 {name}：{state}", name=name, state=state))
        lines.append(t("  EAC 程序：{names}", names=", ".join(self.eac_processes) or t("無")))
        lines.append(t("  遊戲：{game}", game=f"{GAME_EXE} (PID {self.game_pid})" if self.game_pid else t("未執行"))
                     + (t("，由 {parent} 啟動", parent=self.game_parent) if self.game_parent else ""))
        if self.mod_launcher:
            lines.append(t("  mod 載入器：{name}", name=self.mod_launcher))
        return "\n".join(lines)


def evaluate(services: dict[str, str], processes: list[tuple[int, int, str]]) -> EacStatus:
    """services: name -> state string; processes: (pid, parent_pid, exe name)."""
    st = EacStatus(active=False, services=dict(services))
    names = {pid: name for pid, _, name in processes}
    for name, state in services.items():
        if state in ("RUNNING", "START_PENDING", "CONTINUE_PENDING", "STOP_PENDING"):
            st.reasons.append(t("EAC 服務 {name} 正在執行（{state}）", name=name, state=state))
        elif state.startswith("UNKNOWN("):
            st.warnings.append(t("無法確認 EAC 服務 {name} 狀態（{state}）", name=name, state=state))
    st.eac_processes = sorted({n for _, _, n in processes if n.lower() in EAC_PROCESSES + (BOOTSTRAPPER,)})
    if st.eac_processes:
        st.reasons.append(t("偵測到 EAC 程序：{names}", names=", ".join(st.eac_processes)))
    game = next(((pid, ppid) for pid, ppid, n in processes if n.lower() == GAME_EXE), None)
    if game:
        st.game_pid = game[0]
        st.game_parent = names.get(game[1])
        if st.game_parent and st.game_parent.lower() == BOOTSTRAPPER:
            st.reasons.append(t("{exe} 是由 EAC 啟動器 {boot} 啟動的", exe=GAME_EXE, boot=BOOTSTRAPPER))
    st.mod_launcher = next((n for _, _, n in processes if n.lower() in MOD_LAUNCHERS), None)
    st.active = bool(st.reasons)
    return st


def collect() -> EacStatus:
    if sys.platform != "win32":
        return EacStatus(active=None, reasons=[t("EAC 偵測只在 Windows 上執行")])
    return evaluate(_service_states(), _process_list())


# ---------------------------------------------------------------------------- Windows APIs
def _service_states() -> dict[str, str]:
    import ctypes
    from ctypes import wintypes as wt
    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    adv.OpenSCManagerW.argtypes = [wt.LPCWSTR, wt.LPCWSTR, wt.DWORD]
    adv.OpenSCManagerW.restype = wt.HANDLE
    adv.OpenServiceW.argtypes = [wt.HANDLE, wt.LPCWSTR, wt.DWORD]
    adv.OpenServiceW.restype = wt.HANDLE
    adv.CloseServiceHandle.argtypes = [wt.HANDLE]

    class SERVICE_STATUS(ctypes.Structure):
        _fields_ = [(n, ctypes.c_uint32) for n in ("dwServiceType", "dwCurrentState", "dwControlsAccepted",
                                                    "dwWin32ExitCode", "dwServiceSpecificExitCode",
                                                    "dwCheckPoint", "dwWaitHint")]
    adv.QueryServiceStatus.argtypes = [wt.HANDLE, ctypes.POINTER(SERVICE_STATUS)]
    adv.QueryServiceStatus.restype = wt.BOOL

    out: dict[str, str] = {}
    scm = adv.OpenSCManagerW(None, None, 0x0001)            # SC_MANAGER_CONNECT
    if not scm:
        return {n: f"UNKNOWN(error {ctypes.get_last_error()})" for n in EAC_SERVICES}
    try:
        for name in EAC_SERVICES:
            h = adv.OpenServiceW(scm, name, 0x0004)         # SERVICE_QUERY_STATUS
            if not h:
                err = ctypes.get_last_error()
                out[name] = "NOT_INSTALLED" if err == 1060 else f"UNKNOWN(error {err})"
                continue
            try:
                ss = SERVICE_STATUS()
                if adv.QueryServiceStatus(h, ctypes.byref(ss)):
                    out[name] = SERVICE_STATES.get(ss.dwCurrentState, f"STATE_{ss.dwCurrentState}")
                else:
                    out[name] = f"UNKNOWN(error {ctypes.get_last_error()})"
            finally:
                adv.CloseServiceHandle(h)
    finally:
        adv.CloseServiceHandle(scm)
    return out


def _process_list() -> list[tuple[int, int, str]]:
    import ctypes
    from ctypes import wintypes as wt
    k = ctypes.WinDLL("kernel32", use_last_error=True)

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
                    ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", wt.LONG), ("dwFlags", wt.DWORD),
                    ("szExeFile", wt.WCHAR * 260)]
    k.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
    k.CreateToolhelp32Snapshot.restype = wt.HANDLE
    k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
    k.CloseHandle.argtypes = [wt.HANDLE]
    snap = k.CreateToolhelp32Snapshot(0x2, 0)                # TH32CS_SNAPPROCESS
    if snap in (None, ctypes.c_void_p(-1).value):
        return []
    out = []
    try:
        e = PROCESSENTRY32W()
        e.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        ok = k.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            out.append((e.th32ProcessID, e.th32ParentProcessID, e.szExeFile))
            ok = k.Process32NextW(snap, ctypes.byref(e))
    finally:
        k.CloseHandle(snap)
    return out
