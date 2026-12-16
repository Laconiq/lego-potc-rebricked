# Launches the game and mutes its sound, only its own, until it closes: play_muted.ps1 <exe> [arguments].
# Windows remembers an exe's volume from one launch to the next: the channels are therefore set back to full once the game
# is closed, otherwise it would stay muted when the player launches it. Its setting in the mixer is not touched.
param([Parameter(Mandatory)][string]$Exe, [string]$Arguments = '')
$ErrorActionPreference = 'Stop'
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class MMDeviceEnumerator {}
[Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)] interface IMMDeviceEnumerator {
    void EnumAudioEndpoints(int flow, int state, out IMMDeviceCollection devices); }
[Guid("0BD7A1BE-7A1A-44DB-8397-CC5392387B5E"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)] interface IMMDeviceCollection {
    void GetCount(out int n); void Item(int i, out IMMDevice device); }
[Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)] interface IMMDevice {
    void Activate(ref Guid iid, int ctx, IntPtr p, [MarshalAs(UnmanagedType.IUnknown)] out object o); }
[Guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)] interface IAudioSessionManager2 {
    void A(); void B(); void GetSessionEnumerator(out IAudioSessionEnumerator e); }
[Guid("E2F5BB11-0570-40CA-ACDD-3AA01277DEE8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)] interface IAudioSessionEnumerator {
    void GetCount(out int n); void GetSession(int i, [MarshalAs(UnmanagedType.IUnknown)] out object s); }
[Guid("BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)] interface IAudioSessionControl2 {
    void A(); void B(); void C(); void D(); void E(); void F(); void G(); void H(); void I(); void J(); void GetInstance([MarshalAs(UnmanagedType.LPWStr)] out string id); void GetProcessId(out int pid); }
[Guid("1C158861-B533-4B30-B1CF-E853E51C59B8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)] interface IChannelAudioVolume {
    void GetChannelCount(out int n); void SetChannelVolume(int i, float v, ref Guid ctx); void GetChannelVolume(int i, out float v); }
public static class GameAudio {
    static readonly System.Collections.Generic.Dictionary<string, IChannelAudioVolume> seen = new System.Collections.Generic.Dictionary<string, IChannelAudioVolume>();
    public static int Restore() {
        int c, ok = 0; Guid ctx = Guid.Empty;
        foreach (var v in seen.Values) try { v.GetChannelCount(out c); for (int k = 0; k < c; k++) { v.SetChannelVolume(k, 1, ref ctx); ok++; } } catch (COMException) {}
        return ok;
    }
    // Number of channels still audible for this process before the call; -1 with no audio session.
    public static int Silence(int pid) {
        int found = -1, n, m, p, c; Guid iid = typeof(IAudioSessionManager2).GUID, ctx = Guid.Empty; IMMDeviceCollection devices;
        ((IMMDeviceEnumerator)new MMDeviceEnumerator()).EnumAudioEndpoints(0, 1, out devices); devices.GetCount(out n);
        for (int i = 0; i < n; i++) try {
            IMMDevice d; object o; IAudioSessionEnumerator e;
            devices.Item(i, out d); d.Activate(ref iid, 23, IntPtr.Zero, out o);
            ((IAudioSessionManager2)o).GetSessionEnumerator(out e); e.GetCount(out m);
            for (int j = 0; j < m; j++) try {
                object s; e.GetSession(j, out s); ((IAudioSessionControl2)s).GetProcessId(out p);
                if (p != pid) continue;
                var v = (IChannelAudioVolume)s; v.GetChannelCount(out c); found = Math.Max(found, 0); string id; ((IAudioSessionControl2)s).GetInstance(out id); if (!seen.ContainsKey(id)) seen[id] = v;
                for (int k = 0; k < c; k++) { float x; v.GetChannelVolume(k, out x); if (x > 0) { found++; v.SetChannelVolume(k, 0, ref ctx); } }
            } catch (COMException) {}
        } catch (COMException) {}  // device unplugged or session closed in the meantime
        return found;
    }
}
'@
$start = @{ FilePath = $Exe; WorkingDirectory = (Split-Path $Exe); PassThru = $true }
if ($Arguments) { $start.ArgumentList = $Arguments }
$game = Start-Process @start
# For the whole game: it may reopen a session, for example when a headset is plugged in.
while (-not $game.HasExited) {
    $n = [GameAudio]::Silence($game.Id)
    if ($n -gt 0) { Write-Output "sound muted: $n channels" }
    Start-Sleep -Milliseconds $(if ($n -lt 0) { 50 } else { 250 })
}
Write-Output "sound restored: $([GameAudio]::Restore()) channels"
